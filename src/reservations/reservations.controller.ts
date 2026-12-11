import { Body, Controller, Get, Param, Post } from '@nestjs/common';
import { CreateReservationDto } from './dto/create-reservation.dto';
import { ReservationsService } from './reservations.service';
import { CompleteReservationDto } from './dto/complete-reservation.dto';
import { Patch } from '@nestjs/common';

@Controller('reservations')
export class ReservationsController {
  constructor(private readonly reservationsService: ReservationsService) {}

  @Post()
  create(@Body() dto: CreateReservationDto) {
    return this.reservationsService.create(dto);
  }

  @Get()
  findAll() {
    return this.reservationsService.findAll();
  }

  @Get(':id')
  findOne(@Param('id') id: string) {
    return this.reservationsService.findOne(id);
  }
  @Patch(':id/complete')
  complete(
    @Param('id') id: string,
    @Body() dto: CompleteReservationDto,
  ) {
    return this.reservationsService.complete(id, dto.pickupCode);
  }
}
