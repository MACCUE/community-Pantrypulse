import { randomBytes } from 'crypto';
import {
  BadRequestException,
  Injectable,
  NotFoundException,
} from '@nestjs/common';
import { PrismaService } from '../prisma/prisma.service';
import { CreateReservationDto } from './dto/create-reservation.dto';
import { ReservationStatus } from '../generated/prisma/enums';

@Injectable()
export class ReservationsService {
  constructor(private readonly prisma: PrismaService) {}

  private generatePickupCode(): string {
    return randomBytes(3).toString('hex').toUpperCase();
  }

  async create(dto: CreateReservationDto) {
    const recipient = await this.prisma.user.findUnique({
      where: { id: dto.recipientId },
      select: { id: true, role: true },
    });

    if (!recipient) {
      throw new NotFoundException(
        `Recipient user with id ${dto.recipientId} not found`,
      );
    }
    if (recipient.role !== 'RECIPIENT') {
      throw new BadRequestException('Only recipient users can reserve listings');
    }

    return this.prisma.$transaction(async (tx) => {
      const listing = await tx.surplusListing.findUnique({
        where: { id: dto.listingId },
      });

      if (!listing) {
        throw new NotFoundException(`Listing with id ${dto.listingId} not found`);
      }

      if (listing.status !== 'AVAILABLE') {
        throw new BadRequestException('Listing is no longer available');
      }
      if (listing.pickupEnd <= new Date()) {
        throw new BadRequestException('The pickup window has ended');
      }
      if (listing.expiresAt <= new Date()) {
        throw new BadRequestException('The listing has expired');
      }

      // Decrement conditionally in the database. A read-then-write decrement
      // can oversell when two requests reserve the same last units together.
      const stockUpdate = await tx.surplusListing.updateMany({
        where: {
          id: dto.listingId,
          status: 'AVAILABLE',
          remainingQuantity: { gte: dto.quantity },
          pickupEnd: { gt: new Date() },
          expiresAt: { gt: new Date() },
        },
        data: { remainingQuantity: { decrement: dto.quantity } },
      });

      if (stockUpdate.count === 0) {
        const current = await tx.surplusListing.findUnique({
          where: { id: dto.listingId },
        });
        if (!current || current.status !== 'AVAILABLE') {
          throw new BadRequestException('Listing is no longer available');
        }
        if (current.pickupEnd <= new Date()) {
          throw new BadRequestException('The pickup window has ended');
        }
        if (current.expiresAt <= new Date()) {
          throw new BadRequestException('The listing has expired');
        }
        throw new BadRequestException(
          `Only ${current.remainingQuantity} ${current.unit} remaining`,
        );
      }

      const reservation = await tx.reservation.create({
        data: {
          listingId: dto.listingId,
          recipientId: dto.recipientId,
          quantityClaimed: dto.quantity,
          pickupCode: this.generatePickupCode(),
        },
      });

      await tx.surplusListing.updateMany({
        where: { id: dto.listingId, remainingQuantity: 0, status: 'AVAILABLE' },
        data: { status: 'CLAIMED' },
      });

      return reservation;
    });
  }

  async findAll() {
    return this.prisma.reservation.findMany({
      orderBy: { reservedAt: 'desc' },
    });
  }

  async findOne(id: string) {
    const reservation = await this.prisma.reservation.findUnique({
      where: { id },
    });

    if (!reservation) {
      throw new NotFoundException(`Reservation with id ${id} not found`);
    }

    return reservation;
  }

async complete(id: string, pickupCode: string) {
    return this.prisma.$transaction(async (tx) => {
      const reservation = await tx.reservation.findUnique({
        where: { id },
        include: { listing: true },
      });

      if (!reservation) {
        throw new NotFoundException(`Reservation with id ${id} not found`);
      }

      if (reservation.pickupCode !== pickupCode) {
        throw new BadRequestException('Invalid pickup code');
      }

      if (reservation.status === ReservationStatus.PICKED_UP) {
        throw new BadRequestException('Reservation has already been picked up');
      }
      if (reservation.status !== ReservationStatus.RESERVED) {
        throw new BadRequestException('Only active reservations can be completed');
      }

      const updated = await tx.reservation.update({
        where: { id },
        data: {
          status: ReservationStatus.PICKED_UP,
          completedAt: new Date(),
        },
      });

      const estimatedMealsEquiv = reservation.quantityClaimed * 2;
      const estimatedKgSaved = Number((reservation.quantityClaimed * 0.5).toFixed(2));

      await tx.impactLog.create({
        data: {
          listingId: reservation.listingId,
          reservationId: reservation.id,
          estimatedMealsEquiv,
          estimatedKgSaved,
        },
      });

      return updated;
    });
}}
