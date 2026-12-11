import { IsEmail, IsIn, IsNotEmpty, IsOptional, IsString, MinLength } from 'class-validator';

export enum UserRole {
  DONOR = 'DONOR',
  RECIPIENT = 'RECIPIENT',
  ADMIN = 'ADMIN',
}

export class CreateUserDto {
  @IsString()
  @IsNotEmpty()
  @MinLength(2)
  name: string;

  @IsEmail()
  email: string;

  @IsIn([UserRole.DONOR, UserRole.RECIPIENT])
  role: UserRole;

  @IsString()
  @IsOptional()
  location?: string;
}